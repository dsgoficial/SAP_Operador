"""Execute com python-qgis.bat tests/versionamento/prova_dsgp1.py no QGIS 4.

Usa o provedor do repositório e o SAP de teste em loopback. O vetor shuffle
é montado aqui para exercitar o decodificador sem depender de um serviço Rust.
"""
import gzip
import io
import json
import os
import struct
import sys
import unittest
from email.message import Message
from pathlib import Path
from unittest.mock import patch
from uuid import UUID

os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'modules'))

import servidor_falso as sap
from qgis.core import QgsApplication,QgsProject
from versionamento import camadas,client,feature_page as page,provider


def binary(shuffle=True,*,srid=4674,rings=(0,2,2),parts=(0,1,1),features=(0,2,0)):
    # Uma MultiLineString com duas partes e uma feição sem geometria.
    raw=struct.pack('<8i',-510000000,-299999999,17,-1,42,-1,-52,1)
    if shuffle:
        raw=b''.join(raw[j::4] for j in range(4))
    else:
        rings=(0,2,4); parts=(0,1,2); features=(0,2,2)
    body=bytearray()

    def section(data):
        body.extend(bytes(-len(body)%8))
        descriptor=[len(body),len(data)]
        body.extend(data)
        return descriptor

    attrs=section(b'{"ids":["a","b"],"columns":{"id64":[9223372036854775807,null]}}')
    source=dict(type=5,dimensions=2,srid=srid,encoding='delta-i32-shuffle-v1' if shuffle else 'delta-i32',
                coordinates=section(raw),rings=section(struct.pack('<3I',*rings)),
                parts=section(struct.pack('<3I',*parts)),features=section(struct.pack('<3I',*features)))
    head=json.dumps(dict(version=1,count=2,generation=7,dataset='linhas',next=None,schema='a'*64,
                         attributes=attrs,source=source,map=None)).encode()
    head+=b' '*(-len(head)%8)
    return b'DSGP'+struct.pack('<I',len(head))+head+body


def response(data,coding='identity'):
    stream=io.BytesIO(data)
    stream.headers=Message()
    stream.headers['Content-Type']=page.MEDIA_TYPE
    stream.headers['Content-Encoding']=coding
    stream.headers['Content-Length']=str(len(data))
    return stream


class Transport(unittest.TestCase):
    path='/repos/x/features?dataset=linhas&map_geometry=false&limit=500'

    def setUp(self):
        self.client=client.Client('http://localhost')

    def negotiate(self,*capabilities,**limits):
        with patch.object(self.client,'request_text',return_value=json.dumps(dict(capabilities=capabilities,limits=limits))):
            self.client.request('/info')

    def testShuffle(self):
        result=page.decode(binary(),allow_shuffle=True)
        self.assertEqual(result,page.decode(binary(False)))
        first,second=result['items']
        self.assertEqual(first['feature']['properties']['id64'],2**63-1)
        self.assertIsNone(second['_wkb'])
        coordinates=[[[-51.,-29.9999999],[-50.9999983,-30.]],[[.0000042,-.0000001],[-.000001,0.]]]
        self.assertEqual(first['feature']['geometry']['coordinates'],coordinates)
        native=page.decode(binary(),materialize_geometry=False,allow_shuffle=True)['items'][0]
        self.assertEqual(native['_wkb'],sap.wkb_de(first['feature']['geometry']))
        self.assertEqual(native['_bounds'],[-51.,-30.,.0000042,0.])
        self.assertIsNone(native['feature']['geometry'])

    def testMalformed(self):
        with self.assertRaises(ValueError): page.decode(binary())
        for data in (binary(srid=31983),binary(rings=(0,0,4)),binary(parts=(0,1,0)),
                     binary(features=(0,2,1)),binary()[:-1],binary()+b'!'):
            with self.assertRaises(ValueError): page.decode(data,allow_shuffle=True)
        for limits in (dict(max_features=1),dict(max_vertices=3),dict(max_bytes=380),dict(dataset='outro')):
            with self.assertRaises(ValueError): page.decode(binary(),allow_shuffle=True,**limits)

    def testLimits(self):
        for value,expected in [(True,500),(0,500),(250,250),(1000,1000),(5001,5000)]:
            self.negotiate('features_dsgp1',page_features_max=value,binary_feature_bytes=2**40,geometry_vertices=2**40)
            self.assertEqual(self.client.page_features,expected)
            self.assertEqual(self.client.feature_page_bytes,66<<20)
            self.assertEqual(self.client.feature_vertices,2000000)
        self.negotiate('features_dsgp1_shuffle_v1',page_features_max=5000)
        self.assertFalse(self.client.shuffle_features)
        self.assertEqual(self.client.page_features,500)
        with patch.object(self.client,'request_text',return_value='{"items":[],"generation":7}') as request:
            self.assertFalse(self.client.feature_page(self.path)['items'])
            request.assert_called_once_with(self.path)

    def testNegotiation(self):
        self.negotiate('features_dsgp1')
        with patch.object(client,'urlopen',return_value=response(binary(False))) as request:
            self.client.feature_page(self.path)
            req=request.call_args.args[0]
            self.assertTrue(req.full_url.endswith('&format=dsgp1'))
            self.assertEqual(req.get_header('Accept-encoding'),'gzip, zstd' if client._zstd() else 'gzip')
        self.negotiate('features_dsgp1','features_dsgp1_shuffle_v1')
        with patch.object(client,'_zstd',return_value=None),patch.object(
                client,'urlopen',return_value=response(gzip.compress(binary()),'gzip')) as request:
            data=self.client.feature_page(self.path)
            req=request.call_args.args[0]
            self.assertTrue(req.full_url.endswith('&format=dsgp1&packing=shuffle-v1'))
            self.assertEqual(req.get_header('Accept-encoding'),'gzip')
            self.assertEqual(str(data['items'][0]['feature']['properties']['id64']),str(2**63-1))
        with patch.object(client,'urlopen',return_value=response(binary(False))) as request:
            self.client.feature_page(self.path.replace('false','true'))
            self.assertNotIn('packing=',request.call_args.args[0].full_url)

    def testNoRetryOnCorruption(self):
        self.negotiate('features_dsgp1')
        for data,coding in [(binary(),'identity'),(gzip.compress(binary(False))[:-2],'gzip'),
                            (b'bad','zstd'),(binary(False),'unknown')]:
            with patch.object(client,'urlopen',return_value=response(data,coding)) as request:
                with self.assertRaises(client.ServiceError): self.client.feature_page(self.path)
                self.assertEqual(request.call_count,1)
        with self.assertRaises(ValueError): client._decompress(gzip.compress(b'x'*1025),'gzip',1024)

    @unittest.skipUnless(client._zstd(),'Zstandard indisponível')
    def testZstd(self):
        # Quadro Zstandard de um bloco cru, com tamanho conhecido.
        raw=b'DSGP'
        frame=bytes.fromhex('28 b5 2f fd 20 04 21 00 00')+raw
        self.assertEqual(client._decompress(frame,'zstd',4),raw)
        with self.assertRaises(ValueError): client._decompress(frame,'zstd',3)
        with self.assertRaises(ValueError): client._decompress(frame[:-1],'zstd',4)


class Opening(unittest.TestCase):
    names=['aux_revisao_p','cobter_massa_dagua_a']

    @classmethod
    def setUpClass(cls):
        provider.register_provider()

    def setUp(self):
        server,self.state,url=sap.iniciar()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.project=QgsProject.instance()
        self.addCleanup(self.project.removeAllMapLayers)
        self.token=self.state.token
        self.base=camadas.conectar(url,lambda:self.token,self.renew)
        self.client=provider.connection_for(self.base).client
        self.layers=[dict(schema='edgv',nome=name,dataset=name) for name in self.names]
        self.package=dict(repo_id=self.state.atividade,datasets=self.layers)
        self.state.limites['page_features_max']=5000
        self.state.capacidades_extra.append('features_dsgp1_shuffle_v1')

    def renew(self):
        self.token=self.state.token
        return True

    def calls(self,path):
        return [r['query'] for r in self.state.pedidos if r['path'].endswith('/'+path)]

    def open(self,readOnly=False):
        return camadas.abrirCamadas(self.base,self.package,self.layers,somenteLeitura=readOnly)

    def testBatchAndPagination(self):
        self.state.features[self.names[0]]={
            str(UUID(int=i)):dict(id=str(UUID(int=i)),properties={},geometry=dict(type='Point',coordinates=[-51,-30]))
            for i in range(1,5002)}
        ids,errors=self.open()
        self.assertFalse(errors)
        self.assertEqual(len(ids),2)
        self.assertEqual([len(self.calls(k)) for k in ('datasets','model','extent')],[1,1,2])
        layer=self.project.mapLayer(ids[0])
        self.assertFalse(layer.readOnly())
        self.assertEqual(len({str(f['dsg_id']) for f in layer.getFeatures()}),5001)
        pages=[q for q in self.calls('features') if q['dataset']==self.names[0]]
        self.assertEqual(len(pages),2)
        self.assertTrue(all(q['limit']=='5000' and q['packing']=='shuffle-v1' for q in pages))
        self.assertTrue(pages[1]['after'])
        self.state.generation+=1
        layer.reload()
        self.assertEqual(layer.dataProvider()._loader.generation,self.state.generation)
        before=[len(self.calls(k)) for k in ('datasets','model')]
        ids,errors=self.open(True)
        self.assertFalse(errors)
        self.assertTrue(all(self.project.mapLayer(i).readOnly() for i in ids))
        self.assertEqual([len(self.calls(k)) for k in ('datasets','model')],[v+1 for v in before])

    def testRejectMixedBatch(self):
        original=self.client.request_text
        for change in ('generation','model','clone','permission'):
            def intercept(path,*args,**kwargs):
                text=original(path,*args,**kwargs)
                if '/extent?' in path:
                    if change=='generation': self.state.generation+=1
                    if change=='model': self.state.rev_clone+=1
                    if change=='permission': raise client.ServiceError('Acesso negado.',403)
                if change=='clone' and path.endswith('/status'):
                    return json.dumps(dict(json.loads(text),repo_id=self.state.lote))
                return text
            with self.subTest(change=change),patch.object(self.client,'request_text',side_effect=intercept):
                ids,errors=self.open()
                self.assertEqual((ids,len(errors)),([],2))
                self.assertFalse(self.project.mapLayers())
                self.assertIsNone(provider._opening.get())
            self.state.rev_clone=1

    def testReauthentication(self):
        original=self.client.request_text
        def intercept(path,*args,**kwargs):
            if '/extent?' in path and not self.calls('extent'):
                self.state.token+='-novo'
            return original(path,*args,**kwargs)
        with patch.object(self.client,'request_text',side_effect=intercept):
            ids,errors=self.open()
        self.assertFalse(errors)
        self.assertEqual(len(ids),2)
        self.assertEqual(self.client.renewals,1)
        self.assertEqual(len(self.calls('datasets')),2)


if __name__=='__main__':
    app=QgsApplication([],True)
    app.initQgis()
    result=unittest.main(exit=False,verbosity=2).result
    # O registro do provedor Python dura até o fim do processo no QGIS.
    sys.stdout.flush(); sys.stderr.flush()
    os._exit(0 if result.wasSuccessful() else 1)
